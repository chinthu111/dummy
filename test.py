from pycore import IsdOperationParams

class WriteNewItem:
    def __init__(self, name, type_):
        self.name = name
        self.type = type_

    def to_gql(self):
        mutation = """
        mutation {
            createItem(itemData: {
                name: "%s",
                type: "%s"
            }) {
                success
                message
            }
        }
        """ % (self.name, self.type)

        params = IsdOperationParams()  # still needed for pycore
        return mutation, params
